"""The player swinging the felling axe on the map, drawn with the woodhacking scene's own figure.

The woodhacking minigame's chopping scene (``models/minigames/woodhacking_scene.py``)
cuts the player's side sprite into head, torso and legs, draws the arms anew
and poses all of it by the axe's angle. ``ChopperFigure`` is that scene with
only the figure built (no clearing, block or weather), so the felling on the
map swings exactly as the minigame does. ``frame`` draws it at an angle of
the axe, cut to what was drawn and scaled to the player's height on the map,
facing right or (mirrored) left, with where the feet are in it; frames are
kept by angle (in ``ANGLE_STEP`` steps), height and facing.
"""

import random
from typing import Dict, Optional, Tuple

import pygame

from ...models.minigames import woodhacking_scene as scene

#: The axe's angle is drawn in steps of so many degrees, so a swing needs a few dozen frames at most
ANGLE_STEP = 4.0
#: Frames kept at most, the oldest dropped first
KEPT_FRAMES = 240

Frame = Tuple[pygame.Surface, Tuple[float, float]]


class ChopperFigure(scene.ChoppingScene):
    """Only the chopping scene's figure: the player and the axe, posed by the axe's angle."""

    #: The standing figure's height in the scene's pixels
    standing_scene_height = scene._PLAYER_H

    def __init__(self, hair: Optional[str] = None) -> None:   # noqa: the scene's own init builds the whole clearing
        self.hair = hair
        self.rng = random.Random(0)
        self.state = "idle"
        self.charge_t = 0.0
        self.outcome = None
        self._trail = []
        self._squat = 0.0
        self.angle = scene._REST_ANGLE
        self._build_player()
        self._strike_angle, self._axe_len = self._aim_at_log()
        self._axe = self._build_axe()
        self._canvas = pygame.Surface((scene.SCENE_W, scene.SCENE_H), pygame.SRCALPHA)
        self._frames: Dict[Tuple, Frame] = {}

    @property
    def strike_angle(self) -> float:
        """The axe's angle as it strikes (the scene's, where it meets the log)."""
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


_figures: Dict[Optional[str], ChopperFigure] = {}


def chopper(hair: Optional[str] = None) -> ChopperFigure:
    """The figure for that hair colour, made once."""
    figure = _figures.get(hair)
    if figure is None:
        figure = _figures[hair] = ChopperFigure(hair)
    return figure
