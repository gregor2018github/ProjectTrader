"""The player swinging a tool on the map, drawn with the woodhacking scene's own figure.

The woodhacking minigame's chopping scene (``models/minigames/woodhacking_scene.py``)
cuts the player's side sprite into head, torso and legs, draws the arms anew
and poses all of it by the axe's angle. ``ChopperFigure`` is that scene with
only the figure built (no clearing, block or weather), so the felling on the
map swings exactly as the minigame does. ``frame`` draws it at an angle of
the axe, cut to what was drawn and scaled to the player's height on the map,
facing right or (mirrored) left, with where the feet are in it; frames are
kept by angle (in ``ANGLE_STEP`` steps), height and facing.

The figure holds the felling axe (``AXE``) or the building hammer
(``HAMMER``): the same arms and pose, the hammer a wooden mallet like its
picture in the inventory (``build_tools/Sprite_Manager/hammer_painter.py``),
on a handle ``HAMMER_LENGTH`` of the axe's, brought down ``HAMMER_LOWER``
degrees lower, onto what is being built rather than into a trunk.
"""

import random
from typing import Dict, Optional, Tuple

import pygame

from ...models.minigames import woodhacking_scene as scene

#: The axe's angle is drawn in steps of so many degrees, so a swing needs a few dozen frames at most
ANGLE_STEP = 4.0
#: Frames kept at most, the oldest dropped first
KEPT_FRAMES = 240

AXE = "axe"
HAMMER = "hammer"
#: The mallet's handle, a share of the axe's, and how much lower than the axe it strikes, in degrees
HAMMER_LENGTH = 0.62
HAMMER_LOWER = 14.0
# The mallet's wood, lit, middle and shaded, and its end grain (as the hammer's picture)
_PLANK = ((196, 150, 96), (158, 114, 68), (112, 78, 44))
_END_GRAIN = (214, 178, 126)

Frame = Tuple[pygame.Surface, Tuple[float, float]]


class ChopperFigure(scene.ChoppingScene):
    """Only the chopping scene's figure: the player and the tool, posed by the tool's angle."""

    #: The standing figure's height in the scene's pixels
    standing_scene_height = scene._PLAYER_H

    def __init__(self, hair: Optional[str] = None, tool: str = AXE) -> None:   # noqa: not the scene's whole clearing
        self.hair = hair
        self.tool = tool
        self.rng = random.Random(0)
        self.state = "idle"
        self.charge_t = 0.0
        self.outcome = None
        self._trail = []
        self._squat = 0.0
        self.angle = scene._REST_ANGLE
        self._build_player()
        self._strike_angle, self._axe_len = self._aim_at_log()
        if tool == HAMMER:
            self._axe_len *= HAMMER_LENGTH
            self._strike_angle -= HAMMER_LOWER
        self._axe = self._build_mallet() if tool == HAMMER else self._build_axe()
        self._canvas = pygame.Surface((scene.SCENE_W, scene.SCENE_H), pygame.SRCALPHA)
        self._frames: Dict[Tuple, Frame] = {}

    def _build_mallet(self) -> "scene._Part":
        """The building hammer as pixel art like the scene's axe: the ash handle with its leather grip, and at
        its end a block of planks across it, end grain on its striking faces; turned about the fist."""
        px = scene._AXE_PX
        tail = round(scene._AXE_TAIL / px)
        reach = round(self._axe_len / px)
        hy = 8                                             # the handle's row; the head reaches this far either way
        width, height = tail + reach + 6, hy * 2 + 2
        art = pygame.Surface((width, height), pygame.SRCALPHA)

        def dot(x, y, colour):
            if 0 <= x < width and 0 <= y < height:
                art.set_at((x, y), (*colour, 255))

        for x in range(1, tail + reach):
            dot(x, hy - 1, scene._OUTLINE)
            dot(x, hy, scene._ASH_LIGHT)
            dot(x, hy + 1, scene._ASH_GRAIN if x % 6 == 3 else scene._ASH)
            dot(x, hy + 2, scene._OUTLINE)
        for y in range(hy - 1, hy + 3):
            dot(0, y, scene._OUTLINE)
        for x in range(3, tail + 3):
            for y in (hy, hy + 1):
                dot(x, y, scene._LEATHER_LIGHT if (x + y) % 3 == 0 else scene._LEATHER)
        # The head: a block across the handle's end, its faces up and down the striking ends
        hx = tail + reach - 3
        head = pygame.Rect(hx - 3, hy - 6, 8, 15)
        for x in range(head.left, head.right):
            for y in range(head.top, head.bottom):
                tone = 0 if x < head.left + 2 else 2 if x >= head.right - 2 else 1
                if y in (head.top, head.top + 1, head.bottom - 2, head.bottom - 1):
                    dot(x, y, _END_GRAIN)
                else:
                    dot(x, y, _PLANK[tone])
        for y in (head.top + 5, head.top + 10):            # the seams between its planks
            for x in range(head.left, head.right):
                dot(x, y, _PLANK[2])
        pygame.draw.rect(art, (*scene._OUTLINE, 255), head.inflate(2, 2), 1)
        image = pygame.transform.scale(art, (width * px, height * px))
        pivot = pygame.Vector2(tail * px, (hy + 1) * px)
        return scene._Part(image, pivot - pygame.Vector2(image.get_rect().center), pivot)

    @property
    def strike_angle(self) -> float:
        """The tool's angle as it strikes (the scene's, where the axe meets the log; the hammer's lower)."""
        return self._strike_angle

    @property
    def feet(self) -> Tuple[float, float]:
        """Where the figure's feet are in the scene's pixels."""
        return scene._PLAYER_LEFT + self._body_w / 2.0, float(scene._FEET_Y)

    def blade_from_feet(self, angle: float) -> Tuple[float, float]:
        """Where the axe's blade is at that angle, from the feet, in the scene's pixels (facing right)."""
        self.angle = angle
        head = self._axe_head()
        fx, fy = self.feet
        return head.x - fx, head.y - fy

    def frame(self, angle: float, height: int, facing_right: bool) -> Frame:
        """The figure with the axe at that angle, the standing figure `height` pixels tall, and where its feet
        are in the picture."""
        angle = round(angle / ANGLE_STEP) * ANGLE_STEP
        key = (angle, height, facing_right)
        frame = self._frames.get(key)
        if frame is not None:
            return frame
        canvas = self._canvas
        canvas.fill((0, 0, 0, 0))
        self.angle = angle
        self._draw_player(canvas, axe_drawn=False)
        box = canvas.get_bounding_rect()
        if box.width == 0:
            box = pygame.Rect(0, 0, 1, 1)
        scale = height / float(scene._PLAYER_H)
        size = (max(1, round(box.width * scale)), max(1, round(box.height * scale)))
        picture = pygame.transform.smoothscale(canvas.subsurface(box), size)
        fx, fy = self.feet
        feet = ((fx - box.x) * scale, (fy - box.y) * scale)
        if not facing_right:
            picture = pygame.transform.flip(picture, True, False)
            feet = (size[0] - feet[0], feet[1])
        if len(self._frames) >= KEPT_FRAMES:
            self._frames.pop(next(iter(self._frames)))
        frame = (picture, feet)
        self._frames[key] = frame
        return frame


_figures: Dict[Tuple[Optional[str], str], ChopperFigure] = {}


def chopper(hair: Optional[str] = None, tool: str = AXE) -> ChopperFigure:
    """The figure for that hair colour and tool, made once."""
    figure = _figures.get((hair, tool))
    if figure is None:
        figure = _figures[(hair, tool)] = ChopperFigure(hair, tool)
    return figure
