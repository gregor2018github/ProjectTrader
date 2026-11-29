"""The player at work with a tool on the map: stepping up to the work, facing it, swinging blow after blow.

Shared by the felling axe (``felling_axe.py``) and the building hammer
(``building_hammer.py``). When the work starts the player steps up to a spot
beside it (``begin``: glided there at ``STEP_TILES_PER_S``, if a figure could
stand there, else they work from where they are), facing it, and then swings
the tool as the woodhacking minigame's figure does (``chopping_pose.py``):
``step`` moves it on each frame and says when a blow lands; a new swing begins
while the button is held, and letting go ends the work once the swing in hand
is through. While it goes on the swinging figure is drawn in the player's
place (``queue_entry``); afterwards they are left standing turned to it.

Each tool swings its own way (``SWINGS``): the axe high and full, the hammer
lower and quicker (``tree_felling.Swing``'s ``top_angle`` and ``pace``).
"""
import math
from typing import List, Optional, Tuple

import pygame

from ...models.tree_felling import REST_ANGLE, TOP_ANGLE, Swing
from ..layout_modules.chopping_pose import AXE, HAMMER, chopper

#: How fast the player steps up to the work, in tiles a second
STEP_TILES_PER_S = 6.0
#: Each tool's swing: how high it is lifted (degrees, 0 forward and 90 up) and its pace (a share of the axe's times)
SWINGS = {AXE: (TOP_ANGLE, 1.0), HAMMER: (128.0, 0.72)}


class ToolWork:
    """One tool's swinging on the map, and the player's steps up to the work."""

    def __init__(self, tool: str) -> None:
        self.tool = tool
        self.swing: Optional[Swing] = None
        self.facing_right = True
        #: Where the player's feet are stepping to, until they are there
        self.glide: Optional[Tuple[float, float]] = None
        #: Whether the player is at the work (drawn swinging)
        self.active = False

    # -- the figure ----------------------------------------------------------------------------

    def figure(self, player):
        return chopper(getattr(player, "hair", None), self.tool)

    def reach(self, player) -> float:
        """How far in front of the feet the tool's head lands, in world pixels."""
        figure = self.figure(player)
        reach_x, _ = figure.blade_from_feet(figure.strike_angle)
        return reach_x * player.sprite_height / float(figure.standing_scene_height)

    def new_swing(self, player) -> Swing:
        top, pace = SWINGS[self.tool]
        return Swing(self.figure(player).strike_angle, top_angle=top, pace=pace)

    # -- the work --------------------------------------------------------------------------------

    def begin(self, player, spot: Optional[Tuple[float, float]], facing_right: bool) -> None:
        """Start (or go on with) the work: step to `spot` (None: work from where they stand), facing that way."""
        self.active = True
        self.facing_right = facing_right
        self.glide = spot
        stop = getattr(player, "stop_footstep_sound", None)
        if stop is not None:
            stop()
        if self.swing is None:
            self.swing = self.new_swing(player)

    def stop(self) -> None:
        self.active = False
        self.swing = None
        self.glide = None

    @property
    def stepping(self) -> bool:
        return self.glide is not None

    @property
    def striking(self) -> bool:
        return self.swing is not None and self.swing.striking

    def step(self, dt: float, player, tile: int, holding: bool) -> Tuple[bool, bool]:
        """Move the work on: the steps up to it, then the swing. Returns (struck, finished): whether a blow
        landed on this frame, and whether the work is over (the button let go and the swing through)."""
        if not self.active:
            return False, True
        if self.glide is not None:
            fx, fy = player.feet
            gx, gy = self.glide
            step = STEP_TILES_PER_S * tile * dt
            distance = math.hypot(gx - fx, gy - fy)
            if distance <= step:
                player.place_feet(gx, gy)
                self.glide = None
            else:
                player.place_feet(fx + (gx - fx) * step / distance, fy + (gy - fy) * step / distance)
            return False, False                       # the swing waits till they are there
        if self.swing is None:
            if not holding:
                self.face(player)
                self.active = False
                return False, True
            self.swing = self.new_swing(player)
        struck = self.swing.advance(dt)
        if self.swing.done:
            self.swing = None
        return struck, False

    def face(self, player) -> None:
        """Leave the player standing turned to the work."""
        animator = getattr(player, "animator", None)
        if animator is None:
            return
        direction = "right" if self.facing_right else "left"
        if direction in getattr(animator, "frames", {}):
            animator.current_direction = direction
            player.sprite = animator.get_current_frame()
            player.source_sprite = animator.get_current_source_frame()

    # -- drawing ---------------------------------------------------------------------------------

    def queue_entry(self, render_queue: List[dict], game_map, offset_x: int, offset_y: int) -> None:
        """Put the player swinging the tool in place of their own frame in the map's render queue."""
        if not self.active:
            return
        player = game_map.map_player
        entry = next((e for e in render_queue if e.get('owner') is player), None)
        if entry is None:
            return
        camera = game_map.camera
        angle = self.swing.angle() if self.swing is not None else REST_ANGLE
        height = max(8, round(player.sprite_height * camera.zoom))
        picture, (ax, ay) = self.figure(player).frame(angle, height, self.facing_right)
        sx, sy = camera.apply(*player.feet)
        entry['sprite'] = picture
        entry['pos'] = (sx + offset_x - ax, sy + offset_y - ay)
